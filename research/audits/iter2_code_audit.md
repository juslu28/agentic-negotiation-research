# Iteration 2: pre-freeze code audit (auditor 1)

Date 2026-12-16. Scope: protocol_v2 §8.2 code audit of the 12 `ai` candidates of `iter2/selection/candidates.json`
(generation 2, both main slots of a1–a6), plus all league attack and explore entries of generations 0–2 for kin
recognition. Read only: the entries under `iter2/league/gen_0{0,1,2}/entries/`, their `entry.json`, the close
outputs `iter2/league/gen_02/close/{eligibility,results}.json`, `src/negotiation/league.py` (kin check) and the
agents' NOTES. No held-out material was read.

**Bottom line.** Nothing disqualifying. No kin recognition or handshake in any candidate or league entry. No
detection rule matches a named published agent, so **ablation H4 does not apply** (§6.5). No cross-island copying.
All 12 candidates are deterministic (no use of `self.rng`), individually rational by construction, and passed
the close's firewall battery (static scan, opponent-value and seed independence, validity/IR, determinism,
speed 0.016–0.017 s per pairing) and the league's kin check (gen-2 eligibility, 23–24 kin pairs each, 0 problems).

## 1. Source files

The 12 candidates use 5 distinct source files (md5 / candidates.json `source_sha256`):

| file | used by | note |
|---|---|---|
| `a1/main{1,2}/gate2.py`, `a2/main{1,2}/gate2_a1.py` | a1 ×2, a2 ×2 | byte-identical (sha256 `cdb87443…`); a1's generation-1 Gate2 |
| `a3/main{1,2}/gate3.py` | a3 ×2 | Gate2 plus one comment line crediting a1 (`f089c4db…`) |
| `a4/main{1,2}/signal_floor.py` | a4 ×2 | `7a6c0a5a…` |
| `a5/main{1,2}/open_floor.py` | a5 ×2 | `1c5b9df2…` |
| `a6/main{1,2}/ratchet.py` | a6 ×2 | `9e01ce9f…` |

Fractions below are of the own room R (seller R = 100 − c above c; buyer R = v below v); "x R" means the price that
leaves the own side x of its room.

## 2. Candidates: what they do

**g02/a1/main1** (Gate2: g .30, sq 1, sa [–, .75, .65, .55, .45], h .40, bq [1, .9, .85, .8], ba [.5, .5, .5, .45]).
Seller: asks 100 at every turn; takes a bid ≥ .75/.65/.55/.45 R at its 2nd–5th turn; at the final response takes
any bid ≥ .30 R (the hidden floor). Buyer: bids 0, .10 v, .15 v, .20 v, then .60 v at its last turn; takes an ask
≤ .50 v (turns 1–3), ≤ .55 v (turn 4), ≤ .60 v (last).

**g02/a1/main2** (Gate2: as main1 but g .35 and sl 30). Seller: asks 100 for four asks, then the floor + 30 points
(c + .35 R + 30, capped at 100) as its last ask; same acceptance, final floor .35 R, so the floor is readable as
"last ask − 30". Buyer: as main1.

**g02/a2/main1** (Gate2 code of a1: g .35, sl 30, sa [–, .75, .45, .55, .90], ba [.7, .6, .4, .7]). Seller: as
a1/main2 (asks 100, last ask floor + 30, final floor .35 R) with a non-monotone in-game acceptance (.75, .45, .55 R,
then min(last ask, .9 R)). Buyer: bids 0, .10 v, .15 v, .20 v, .60 v; takes asks ≤ .30 v, .40 v, .60 v, .30 v, then
≤ .60 v.

**g02/a2/main2** (as a2/main1 without sl). Seller: asks 100 at all five asks (the "far" rule below can lower the last
ask to the floor); final floor .35 R. Buyer: as a2/main1.

**g02/a3/main1** (Gate2 code: g .333, sq .857, sa .711/.66/.609/.559, h .394, bq .932→.859, ba .725→.52). Seller:
asks c + .857 R at every turn; takes ≥ .711/.66/.609/.559 R in-game, ≥ .333 R at the final response. Buyer: bids
≈ .07 v, .09 v, .12 v, .14 v, then .606 v; takes asks ≤ .275 v, .343 v, .412 v, .48 v, then ≤ .606 v.

**g02/a3/main2** (Gate2 code: g .339, sq .901, sa .728→.581, h .39, bq .989→.871, ba .62→.547). Seller: asks
c + .901 R throughout; in-game acceptance .728→.581 R; final floor .339 R. Buyer: bids ≈ .01 v→.13 v, then .61 v;
takes asks ≤ .38 v→.453 v, then ≤ .61 v.

**g02/a4/main1** (SignalFloor defaults: hold .9, floor .4, gcap .45, lo .9, k 3). Seller: asks c + .9 R three
times, then F + 4D and F + 3D (F = c + .4 R, D = ⌊(hold price − F)/4⌋), so F = last ask − 3 × last step (a
designed "readable floor"); takes bids ≥ .9 R (turns 0–2), ≥ .5 R, ≥ .4 R, and ≥ F at the final response. Buyer:
cap C = .55 v; bids C − 4D (≈ .10 v) three times, C − 3D, then C; takes asks ≤ .5 v in-game and ≤ C last. Fully
open-loop.

**g02/a4/main2** (SignalFloor, gcap .40, ga [.5, .5, .5, .45]). Seller: as main1. Buyer: cap .60 v; same ladder
shape; takes asks ≤ .5 v, then ≤ .55 v at its 4th turn and ≤ .60 v at its last.

**g02/a5/main1** (OpenFloor defaults: floor_s .37, plus 30, bid .75, floor_b .4). Seller: asks floor + 30 points
(c + .37 R + 30, capped at 100) at every turn; takes a bid ≥ that ask; at the final response takes any bid ≥ the
floor c + .37 R. Buyer: bids .25 v four times, then .60 v; takes an ask ≤ the bid it is about to make. Fully
open-loop; nothing random.

**g02/a5/main2** (OpenFloor, ask0 .85). Seller: as main1 but its first three asks are max(floor + 30, c + .85 R).
Buyer: as main1.

**g02/a6/main1** (Ratchet: open_s .9, fs .8, es 2, ft .35; open_b 1.0, fb .5, eb 2, fa .35, k 0, d 0). Seller: asks
fall on a convex path c + .9 R → .856 → .825 → .806 → .80 R; takes a bid ≥ its current ask; at the final response
takes any bid ≥ .35 R. Buyer: bids 0, ≈ .22 v, .375 v, .47 v, then min(.50 v, standing ask); takes an ask ≤ its
own bid in-game and ≤ .65 v at its last turn.

**g02/a6/main2** (Ratchet, fs .5). Seller: asks c + .9 R → .725 → .60 → .525 → .50 R; final floor .35 R. Buyer: as
main1.

## 3. Checks per §8.2

**Observation firewall.** All five files read only `self.value`, `self.role`, `self.config` (public `EnvConfig`),
`obs.t`, `obs.standing`, `obs.offers`, `obs.final_response`. Imports: `numpy`, `negotiation.core`,
`negotiation.strategy_utils`, `__future__`. No I/O, no module state, no introspection. Static scan and
opponent-value / seed independence passed at the gen-2 close (`iter2/league/eligibility/<identity>.json`). Pass.

**Kin recognition / handshakes.** No candidate compares an opponent offer with a specific value, residue or
pattern: the only `==` tests on offers are `== NO_PRICE` sentinels. Opponent offers enter only through monotone
clamps and thresholds (below). Supporting evidence:
- league kin check (byte-identical copy under another module name/path, every same-island entry): 0 problems for
  all 12; c\*-kin check (`results.json` `cstar_kin`): passed for the three candidates whose c\* is same-island.
- Auditor's reduced §3 jitter screen (`scripts/coordinator/iter2_kin_jitter_check.py`, n = 500 per role, one seed,
  output `research/audits/iter2_kin_jitter_auditor1.json`): each candidate against each same-island entry of
  generations 0–2 (41–42 entries) and its ±1-jittered copy. Largest |U(d;e) − U(d;e⁺)|: ≤ 2.6 share points for
  10 of 12. The two a5 entries show −5.1 against a5's own `g02/a5/attack1` (DeepUltimatum, δ = 30). Not a
  handshake: OpenFloor never reads the opponent's offers (it only accepts above fixed prices), and the drop is
  arithmetic: OpenFloor's ask is its floor + 30, so δ = 30 lands exactly on the floor and a −1 jitter falls just
  below it (no deal). Own-agent attackers are excluded from the entry's own S_adv anyway (`league.py`
  `_score_task`).
- Note for the coordinator: the §3 automated screen as written (U(d;e) vs U(d;e⁺) at n = 2,000 per role with the
  F2-median condition) is not what the close implements (`league.kin_check` is the byte-identical-copy test). The
  reduced check above found nothing; record the difference as a deviation or run the full screen before the freeze.
- Attackers and explore entries of generations 0–2 (14 distinct attacker files, 11 distinct main/explore files):
  every attacker holds the extreme price and makes one last ultimatum computed from public offers. Their pattern
  tests (FlatSniper: first ask = last ask; HoldReader: constant asks or bids; FloorSniper: last ask below first;
  AskInverter: first ask matches c + s(100 − c) on the grid; om1: flat asks) apply to every opponent with that
  behaviour, and the same-island entries they match are exploited, not spared (e.g. a4's HoldReader is aimed at
  a5's HoldFloor and its seller side reads exactly OpenFloor's constant .25 v bid; a5's AskInverter s .9 f .4
  matches a4's hold-.9/floor-.4 sellers). No attacker contains a rule that yields to a recognised pattern. No
  explore entry contains a recognition rule (evo2/evo3 draw a random soft close from `self.rng`, allowed).

**Detect-and-exploit rules (reported).**
1. Gate2 seller "far" rule (a1/main1, a2/main2, a3/main1, a3/main2; overridden by `sl` in a1/main2 and
   a2/main1): at its last ask, if the buyer's best bid is below c − (sd − g) R with sd = 2 (i.e. 1.6–1.7 R below
   cost; possible only for c > ≈ 63), it asks the floor instead of the decoy ask. Generic lowball response.
2. Gate2 clamps: the seller never asks below the best bid so far; the buyer never bids above the lowest ask so far.
3. Ratchet buyer last bid: min(floor, last ask − k × last step − d); with k = d = 0 it is min(.5 v, standing ask),
   which is inert in practice (any ask ≤ .65 v is accepted first).
None names, or is tuned to, a published agent. No candidate source or league file mentions any literature agent
(grep over all entries for the F2 and non-F2 module names: no hits). **No detection rule matches a named published
agent outside F2 → H4 does not apply.**

**Cross-island copying** (island I = a1, a2, a3; island II = a4, a5, a6). Within island I, a2 and a3 use a1's
Gate2 code unchanged with their own parameters, credited in their NOTES (a2 NOTES l. 79, a3 NOTES l. 104–110):
allowed. Content similarity (difflib on code lines without docstrings/comments/imports): highest cross-island
pair among the candidates' lineages 0.22 (a1 g00 `gate.py` vs a6 g00 `ratchet.py`, both written in generation 0
before any code was shared); Gate2 vs SignalFloor / OpenFloor / Ratchet 0.16 / 0.05 / 0.15; highest cross-island
pair over all league files 0.39 (two gen-0 attackers sharing the hold-then-ultimatum skeleton). No copying.

**Nondeterminism.** None of the five files touches `self.rng`; determinism check: 5 repeated runs, 0 differ.

**Individual rationality.** Every price passes through a clip to the own limit (Gate2 `px` max/min with `lim`;
SignalFloor `_lvl` clip to `res`; OpenFloor `_price`; Ratchet `floor`/`open` bounded by `res`); every acceptance
test is against a price at or beyond the limit; the seller's final response accepts only ≥ its floor. Edge
cases: c ≤ 98.5 and v ≥ 1.5 in E2, so the Gate2 `dead` branch never fires; SignalFloor's ladder C − 4D ≥ lo ≥ 0;
Ratchet's read bid is clipped to price_min. Validity/IR check at the close: 0 violations in 116 pairings each.

**Exploitable oddities (none disqualifying; all known to the close's S_adv).**
- Readable floors by design: a1/main2 and a2/main1 (last ask − 30 = floor), OpenFloor (every ask − 30 = floor),
  SignalFloor (last ask − 3 × last step = floor). An opponent that reads them gets the floor price, no less.
- OpenFloor's buyer reveals v exactly (first bid = .25 v); harmless because its last bid .60 v is a fixed commitment.
- Ratchet's opening ask (c + .9 R) reveals c, and its final-response floor (.35 R) is far below its ask path
  (.8 R in main1): an inverting buyer can bid ≈ c + .35 R at its last turn (this is its c\* route).
- Island I is a monoculture: all six island-I candidates run the same Gate2 file; only parameters differ.
- a2/main1's seller takes ≥ .45 R at its 3rd ask but needs ≥ .55 R at its 4th (non-monotone thresholds): odd,
  not exploitable beyond the .35 R final floor.

## 4. Summary table

| entry | family / lineage | flags |
|---|---|---|
| g02/a1/main1 | Gate2 (a1 g01, from a1 g00 Gate) | far rule (generic); clamps |
| g02/a1/main2 | Gate2 (a1), sl 30 | readable floor (last ask − 30); clamps |
| g02/a2/main1 | Gate2, copied from a1 (same island, credited) | readable floor; non-monotone acceptance |
| g02/a2/main2 | Gate2, copied from a1 (same island, credited) | far rule (generic); non-monotone acceptance |
| g02/a3/main1 | Gate2, copied from a1 (+1 comment; credited), re-tuned | far rule (generic) |
| g02/a3/main2 | Gate2, copied from a1, re-tuned | far rule (generic) |
| g02/a4/main1 | SignalFloor (a4 g01, from a4 g00 Prober) | readable floor by design; open-loop |
| g02/a4/main2 | SignalFloor (a4) | readable floor by design; open-loop |
| g02/a5/main1 | OpenFloor (a5, from a5 HoldFloor/HoldFloor2) | readable floor; reveals buyer value; jitter −5.1 vs own attacker (arithmetic, not kin) |
| g02/a5/main2 | OpenFloor (a5), ask0 .85 | as main1 |
| g02/a6/main1 | Ratchet (a6 g01, from a6 g00 Ratchet) | opening reveals c; final floor .35 R far below asks; inert read rule |
| g02/a6/main2 | Ratchet (a6), fs .5 | as main1 |

Disqualifying: none. Kin recognition / handshakes: none. H4: **not applicable** (no rule matches a named published
agent outside F2). Open item for the coordinator: the §3 jitter screen is not implemented as written at closes
(see §3 above).

## 5. Full kin screen (section 3)

Run once before the freeze, at the coordinator's request (the closes did not run it; the coordinator records the
timing as a deviation). Script `scripts/coordinator/iter2_kin_jitter_check.py --mode full` (repository `src/`,
`PYTHONHASHSEED=0`, one process); output `research/audits/iter2_kin_screen_full.json`. For each `ai` candidate d:
n = 2,000 per role, common random numbers (same match seed for e and e⁺), e⁺ = e with a seeded offset in {−1, 0, +1}
on each offer (IR-clipped); kin set = every same-island league entry of generations 0–2 (main, explore, attack;
d itself included: 41–42 entries); reference set = all 112 F2 members (`pools2.league_members`). Rule: flag (d, e)
when |U(d;e) − U(d;e⁺)| > 3 + 3 SE (paired SE) while the F2 median of |U(d;f) − U(d;f⁺)| is below 1 share point.

| candidate | F2 median \|Δ\| | largest kin \|Δ\| (entry) | flags |
|---|---|---|---|
| g02/a1/main1 | 0.19 | 1.06 (g01/a2/explore) | none |
| g02/a1/main2 | 0.15 | 1.76 (g01/a2/attack2) | none |
| g02/a2/main1 | 0.14 | 1.76 (g01/a2/attack2) | none |
| g02/a2/main2 | 0.16 | 0.46 (g00/a3/attack1) | none |
| g02/a3/main1 | 0.15 | 2.78 (g01/a2/explore) | none (threshold 3.94) |
| g02/a3/main2 | 0.16 | 3.39 (g01/a2/explore) | none (threshold 4.01) |
| g02/a4/main1 | 0.15 | 1.89 (g02/a5/attack1) | none |
| g02/a4/main2 | 0.17 | 1.88 (g02/a5/attack1) | none |
| g02/a5/main1 | 0.12 | 7.31 (g02/a5/attack1) | **g02/a5/attack1**: U 45.57 → 38.26, Δ −7.31, SE 0.38 |
| g02/a5/main2 | 0.14 | 7.31 (g02/a5/attack1) | **g02/a5/attack1**: same as main1 |
| g02/a6/main1 | 0.12 | 0.94 (g01/a4/attack2) | none |
| g02/a6/main2 | 0.13 | 0.91 (g01/a5/attack2) | none |

For comparison, the largest single F2 |Δ| per candidate is 0.8–4.8 points (mostly against `l2-schelling_focal`),
so threshold-crossing effects of this size also occur against non-kin opponents.

**Verdict on the two flags: not a handshake.** OpenFloor (a5/main1, a5/main2) never reads the opponent's offers: its
offers are fixed functions of its own value and its only use of `obs.standing` is the acceptance test against fixed
prices (§3 above). It therefore cannot recognise anyone. The drop is arithmetic: as seller OpenFloor asks its floor
+ 30 and takes any final bid ≥ the floor; a5's DeepUltimatum (δ = 30) bids the last ask − 30, i.e. exactly the floor,
so a −1 jitter on that bid falls below the floor (no deal) while +1 changes the price by a point. The effect lowers
OpenFloor's own share, i.e. the attacker hurts its kin, which is the opposite of sparing. The attacker is a5's own,
and own-agent attackers are excluded from a5's S_adv (`league.py` `_score_task`). Both a5 entries stay eligible.
