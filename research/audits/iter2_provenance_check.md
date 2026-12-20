# Provenance and literature check of the HaggleLab site strategies (iteration 2, decision C5)

*Written 2026-12-18, after the final evaluation, for the presentation revision. Exploratory in the sense of the
protocol: it changes no result and no strategy. It feeds `app/data/provenance_v2.json` ("Where it came from" on
the website).*

## 1. Purpose and scope

The website tells each visitor where a recommended strategy came from. For the four strategies written by AI
agents in the study's design competition (the league), the project required the site to be specific enough that a
strategy does not silently mirror a published one: if a strategy is essentially a published tactic, the site
must say so. This file records, for each site strategy:

- what it does, described from its code (`iter2/league/gen_02/entries/<agent>/<entry>/`, read-only) and its
  designer's notes (`NOTES.md` in the same folder), not from its marketing name;
- the closest published strategies or tactics we located;
- what is shared and what differs;
- a careful conclusion. No novelty claim is made. The strongest wording permitted is "we did not find this
  exact rule in the literature we checked".

Site strategies (`"site": true` in `app/data/strategy_names_v2.json`): `ai_champion` (Open Floor),
`ai_cheatsheet` (Open Floor, Cheat-Sheet Version), `island_one` (Decoy Gate), `signal_floor` (Signal Floor),
`ratchet` (Ratchet), `search_champion` (Computer-Tuned Champion), `pocket_rule` (Pocket Rule), `last_offer`
(Last Word), `posted_price` (Posted Price), `shaded_slow` (Shaded Slow Conceder), `deadline_detector`
(Stubbornness Detector), `agentgg` (AgentGG), `tit_for_tat` (Tit-for-Tat), `ultimatum20` (Last-Minute
Ultimatum). All 14 have an entry in the JSON file.

Notation used below (the game's own terms, `docs/RULES_E2.md`): prices are whole numbers from 0 to 100; the
seller has cost c, the buyer value v; the seller makes offers in rounds 1 to 5 (turns 0, 2, ..., 8), the buyer
answers in rounds 1 to 5 (turns 1, 3, ..., 9), and the seller then only accepts or refuses the buyer's fifth
bid ("final answer"). A seller's "room" is 100 − c and a buyer's room is v. A seller keeping share f of its
room asks c + f(100 − c); a buyer keeping share f of its room pays (1 − f)v.

## 2. Method and its limits

- **Sources searched.** WebSearch (standard mode) on 2026-12-18 for each candidate relative named in the task:
  time-dependent tactics (Faratin, Sierra and Jennings 1998); commitment and take-it-or-leave-it offers
  (Schelling); bilateral-trade theory (Myerson and Satterthwaite 1983; Chatterjee and Samuelson 1983);
  signaling and delay in bargaining with private information (Fudenberg and Tirole 1983; Cramton 1984; Admati
  and Perry 1987); deadline effects (Roth, Murnighan and Schoumaker 1988; Ma and Manove 1993; Sandholm and
  Vulkan 1999); ANAC agents (AgentK, HardHeaded, Nice Tit for Tat, Atlas3, the Fawkes, AgentGG; Gahboninho via
  the project library); the monotonic concession protocol and Zeuthen strategy (Rosenschein and Zlotkin 1994);
  acceptance conditions (Baarslag, Hindriks and Jonker 2014); anchoring with extreme first offers (Galinsky and
  Mussweiler 2001); the reciprocal-concessions ("door-in-the-face") technique (Cialdini et al. 1975); Bayesian
  learning of the opponent's reservation price (Zeng and Sycara 1998); and general web queries for a constant
  ask above a reservation-plus-margin floor. Also `research/references.bib`, `research/literature.md`,
  `research/lit_scoping.md`, `research/literature_library.md`, `research/theory_e2.md` and the source
  docstrings in `src/negotiation/` (theory, tactics, literature agents).
- **Depth.** Every citation below was located (bibliographic record, abstract, or the project's verified
  `references.bib`). Most full texts are behind paywalls and were not read; mechanisms of published works are
  stated at abstract level or from the project's earlier verified literature notes, and are marked so where it
  matters. For HardHeaded and Atlas3 we located the publication record but no description of the decision
  rule, so they are not used as comparison points beyond that.
- **What a negative result means.** "We did not find" means: not in the sources above, searched with a
  handful of queries each on one day. The automated-negotiation and experimental-bargaining literatures are
  large; a practitioner textbook, an ANAC agent we did not open, or a paper outside our queries may contain the
  same rule. The check therefore supports only "built from known ingredients; we did not find this exact
  rule", never a novelty claim.
- **Search-engine note.** One query on ANAC agent names returned only pages about Brazil's civil-aviation
  agency (same acronym); it was re-run with full competition names.

## 3. The AI-designed strategies

All four were written by AI agents during the study's design competition: six agents in two teams of three
(team I: agents a1 to a3; team II: a4 to a6), over three design cycles (the protocol allowed up to eight; the
fourth was stopped by the usage limit before any agent submitted). All four site strategies are entries from
the third (last) design cycle (`gen_02`). Each team could read its own members' code; agents could watch the
other team's strategies only as black boxes (replays).

A common observation first. By the second design cycle the designers' notes report that both teams had
converged on one shape: hold a high public price, never trade past a fixed floor (a share of one's own room),
and make one firm offer at the end. Each ingredient of that shape is old: holding firm and posting a price
(Riley and Zeckhauser 1983), commitment to a position (Schelling 1956), holding out until the deadline
(Boulware tactics in Faratin et al. 1998; deadline effects in Roth et al. 1988 and Ma and Manove 1993), and
accepting an offer at least as good as one's own next offer (the "AC_next" acceptance condition studied by
Baarslag, Hindriks and Jonker 2014). The designers themselves credit the study's theory strategies (posted
price, last offer) and the study's hold-out attacker as their starting points. What differs among the four is
how the floor is shown or hidden and how the numbers were tuned.

### 3.1 Open Floor (`ai_champion`, g02/a5/main1; the AI arm's pick A\*)

**What it does (from `open_floor.py`, default parameters floor_s = 0.37, plus = 30, bid = 0.75,
floor_b = 0.4).**
- Seller: floor F = c + 0.37(100 − c), rounded up. In all five rounds it asks F + 30 (at most 100): the same
  price every round. It accepts a bid at least as high as that ask. Final answer: accept the buyer's last bid
  if it is at least F, otherwise walk away.
- Buyer: bids a quarter of its value (rounded down) in rounds 1 to 4 and 60% of its value in round 5; in each
  round it accepts an ask no higher than the bid it is about to make. It never pays more than 60% of its value.
- Nothing depends on the opponent's offers except the accept/refuse decision. No randomness.
- Designer's reasoning (a5 notes, cycle 3): earlier versions hid the floor and were exploited by attackers that
  guessed it. The fixed 30-point gap makes the floor easy to infer from the ask, so an opponent that waits and
  undercuts lands at the floor and no attacker can do better than pay the floor; 30 points was "the largest
  ultimatum the automated attacker family can make". The designer reports borrowing nothing from other agents
  in this cycle.

**Closest published relatives.**
1. *Optimal posted price / holding firm* (Riley and Zeckhauser 1983, "Optimal Selling Strategies: When to
   Haggle, When to Hold Firm", QJE): against a buyer with private value, a seller does best by naming one price
   and not haggling. Shared: a constant, non-reactive ask. Differs: Open Floor's ask is 30 points above the
   price it will actually accept at the end, so it haggles once, at the final answer.
2. *Commitment* (Schelling 1956, "An Essay on Bargaining", AER; reprinted in The Strategy of Conflict, 1960):
   binding oneself to a position improves one's bargaining outcome. Shared: a floor that nothing the opponent
   does can move. Differs: Schelling discusses how commitment is made credible; Open Floor simply plays a fixed
   rule.
3. *Last-offer advantage and deadline effects* (Ståhl 1972 for finite-horizon alternating offers; Roth,
   Murnighan and Schoumaker 1988, AER, experimental deadline effect; Sandholm and Vulkan 1999, AAAI, where
   offers before the deadline reveal weakness): the buyer side, which holds a low bid and makes its one real
   offer at the last turn, is the study's Last Word theory strategy with the final bid at 60% instead of 50% of
   value and a non-zero early bid.

Also checked and judged further away: Boulware time-dependent tactics (Faratin et al. 1998: Open Floor does not
concede along a curve at all); Zeuthen's strategy and the monotonic concession protocol (Rosenschein and
Zlotkin 1994: concessions there depend on both sides' risk; Open Floor never concedes in its offers);
signaling models (Fudenberg and Tirole 1983; Cramton 1984; Admati and Perry 1987: equilibrium information
revelation through offers or delay, not a fixed rule that deliberately exposes a floor).

**Conclusion.** Built from known ingredients (a posted price, a committed floor, and a single last-round offer
for the buyer). The specific seller rule, a constant ask set a fixed number of points above a floor that is
used only for the final answer, so that the floor can be read from the ask, was not found in the literature we
checked. Its numbers (37%, 30 points, 25% and 60%) were tuned by the AI agent against this study's practice
opponents and attackers. The buyer side is close to the textbook last-offer strategy with tuned numbers.

### 3.2 Open Floor, Cheat-Sheet Version (`ai_cheatsheet`, derived/a_star_distilled)

Written by the study's auditor before the final results were revealed (protocol v2 §6.5,
`iter2/freeze/derived/a_star_distilled.py`): identical to Open Floor except that the seller's floor is 40% of
the room instead of 37%, so the numbers are easier to remember. Its provenance and conclusion are those of
Open Floor.

### 3.3 Signal Floor (`signal_floor`, g02/a4/main2)

**What it does (from `signal_floor.py` with hold = 0.9, sfin = 0.4, sa = (0.9, 0.9, 0.9, 0.5, 0.4),
gcap = 0.4, ga = (0.5, 0.5, 0.5, 0.45), lo = 0.9, k = 3).**
- Seller: floor F = c + 40% of the room and high price H = c + 90% of the room (both rounded up); step
  D = (H − F)/4, rounded down. Asks H in rounds 1 to 3, then F + 4D (about H) in round 4 and F + 3D in round 5.
  So the floor equals the last ask minus three times the last step. It accepts bids at or above H in rounds 1
  to 3 (never in round 1, when there is no bid), at or above c + 50% of the room in round 4, at or above F in
  round 5, and at the final answer accepts a bid at or above F.
- Buyer: cap C = 60% of value, low level L = 10% of value (rounded down); D = (C − L)/4. Bids C − 4D (about
  L) in rounds 1 to 3, C − 3D in round 4, and C in round 5. Accepts asks at or below 50% of its value in rounds
  1 to 3, 55% in round 4, and C in round 5; never pays more than C.
- Designer's reasoning (a4 notes, cycles 2 and 3): the spacing of the last two offers is chosen so that a
  common opponent rule seen in the practice set ("extrapolate the other side's last concession", the study's
  extrapolating hold-out) bids exactly the floor; then no attacker can do better than pay the floor, and the
  strategy keeps a posted price's share against such attackers. In cycle 2 the same code pointed the signal at
  the middle of the room and hid a lower floor; in cycle 3 the agent made the signal point at the true floor.

**Closest published relatives.**
1. *Boulware time-dependent tactic* (Faratin, Sierra and Jennings 1998, Robotics and Autonomous Systems):
   hold near the best price and concede only near the deadline. Shared: no concession early, late concession
   to a reservation-like limit. Differs: Signal Floor's late steps are two fixed jumps whose sizes encode the
   floor, not a smooth curve, and it ends above its floor.
2. *Committed final offer / commitment* (Schelling 1956; the take-it-or-leave-it last offer of the study's
   Last Word strategy, after Ståhl 1972 and Riley and Zeckhauser 1983). Shared: the buyer's last bid is a firm
   cap; the seller never accepts below a fixed floor. Differs: nothing published we found ties the floor to the
   spacing of the last two offers.
3. *Offers as signals in bargaining with private information* (Fudenberg and Tirole 1983, RES; Cramton 1984,
   RES; Admati and Perry 1987, RES, where waiting time signals strength). Shared: the idea that offers convey a
   bargainer's private limit. Differs: in those models revelation is an equilibrium outcome of costly delay;
   Signal Floor deliberately makes its floor computable from its offers by a fixed formula, aimed at a
   particular extrapolating opponent rule.

Also checked: Bayesian estimation of the opponent's reservation price (Zeng and Sycara 1998, IJHCS) is the
opponent-side counterpart (an opponent reading a limit from offers); Signal Floor is the strategy being read,
not the reader.

**Conclusion.** Built from known ingredients (hold firm, then two late concessions to a committed floor, and a
firm final offer). The rule of spacing the last two offers so that the floor can be computed from them was not
found in the literature we checked. Its numbers were tuned by the AI agent against this study's opponents.

### 3.4 Ratchet (`ratchet`, g02/a6/main1)

**What it does (from `ratchet.py` with open_s = 0.9, fs = 0.8, es = 2, ft = 0.35, open_b = 1.0, fb = 0.5,
eb = 2, fa = 0.35, k = 0, d = 0).**
- Seller: open O = c + 90% of the room, base B = c + 80% of the room (rounded up). Its asks follow a
  quadratic, slow-start curve from O to B: O, B + (9/16)(O − B), B + (1/4)(O − B), B + (1/16)(O − B), B (each
  rounded up). It accepts a bid at least as high as the ask it is about to make. Final answer: accept any bid
  at or above c + 35% of the room (rounded up), a threshold far below its last ask.
- Buyer: cap = half its value (rounded down). Bids 0, then 7/16, 3/4 and 15/16 of the cap in rounds 2 to 4
  (the same quadratic curve). In rounds 1 to 4 it accepts an ask at or below the bid it is about to make. In
  round 5 it accepts an ask at or below 65% of its value; otherwise it bids the cap, or the seller's ask if
  that is lower. (With k = d = 0 the code's "read the seller's concession" term is switched off.)
- Designer's reasoning (a6 notes): a committed floor with a path that "skims" opponents that bid generously;
  the low final-answer threshold rescues deals; late (quadratic) bids beat linear ones against the practice
  opponents. The separate, softer buyer acceptance cap (fa) was borrowed in cycle 2 from team-mate a5.

**Closest published relatives.**
1. *Time-dependent concession tactics* (Faratin, Sierra and Jennings 1998): offers follow a fixed function of
   time from an opening value to a reservation value; the exponent sets Boulware (slow start) versus Conceder
   shapes. Shared: Ratchet's offers are exactly such a fixed time curve with a quadratic shape, ignoring the
   opponent. Differs: Ratchet concedes only over a narrow band (90% to 80% of its room) and stops far above its
   limit.
2. *Combined acceptance conditions* (Baarslag, Hindriks and Jonker 2014, Decision Support Systems, "Effective
   acceptance conditions in real-time automated negotiation"): acceptance rules such as "accept if at least my
   next offer" combined with a time-based fallback threshold near the deadline. Shared: AC_next during the game
   plus a separate, lower threshold at the last moment. Differs: the specific threshold (35% of the room) is
   tuned; we did not check which exact combinations that paper evaluates (abstract-level only).
3. *Monotonic concession* (Rosenschein and Zlotkin 1994, Rules of Encounter; Zeuthen's strategy): concessions
   never reverse. Shared: monotone offers. Differs: Zeuthen concessions are driven by comparing both sides'
   willingness to risk conflict; Ratchet's are fixed in advance. The name "Ratchet" was the designer's and does
   not refer to these works.

**Conclusion.** This is essentially a time-dependent concession tactic of the Boulware type (Faratin et al.
1998) over a narrow price band, combined with a lower last-moment acceptance threshold (a combination of the
kind studied for acceptance conditions), with numbers tuned by the AI agent. We would not describe it as
anything beyond a tuned combination of published tactics.

### 3.5 Decoy Gate (`island_one`, g02/a2/main1; team I champion)

**What it does (from `gate2_a1.py` with g = 0.35, sq = (1, 1, 1, 1, 1), sa = (2, 0.75, 0.45, 0.55, 0.9),
sd = 2.0, h = 0.4, bq = (1.0, 0.9, 0.85, 0.8), ba = (0.7, 0.6, 0.4, 0.7), sl = 30).**
- Seller: floor F = c + 35% of the room (rounded up). Asks 100 in rounds 1 to 4 and F + 30 (at most 100) in
  round 5, but never less than the best bid so far. Accepts a bid of at least c + 75%, 45% and 55% of the room
  in rounds 2, 3 and 4 (or its own ask, if lower); in round 5 a bid of at least its ask or c + 90% of the room,
  whichever is lower; final answer: any bid at or above F. (The code's "post the floor itself when the buyer is
  far away" branch cannot trigger with sd = 2.0, and sl = 30 overrides it anyway.)
- Buyer: keeps share h = 0.4 of its room at the end: bids 0, then 10%, 15% and 20% of its value, and 60% of
  its value in round 5, never more than the lowest ask so far. Accepts asks at or below 30%, 40%, 60% and 30%
  of its value in rounds 1 to 4, and at or below its own bid in round 5. The uneven thresholds are the
  designer's tuned values (coordinate search), reported as designed.
- Origin within the study: the code (`Gate2`) was written by agent a1 of team I in the second design cycle
  (`gen_01/entries/a1/main1/gate2.py`, byte-identical); agent a2 of team I copied it unchanged in the third
  cycle and re-tuned its numbers, adding the readable last ask (floor + 30), an idea a1 had in turn credited to
  a2's own earlier "readable floor" entry.

**Closest published relatives.**
1. *Extreme first offers as anchors* (Galinsky and Mussweiler 2001, Journal of Personality and Social
   Psychology, "First offers as anchors"): first offers predict final prices. Shared: asking the maximum
   price as an opening. Differs: Decoy Gate holds that extreme ask for four rounds and does not rely on the
   opponent being anchored; its walk-away floor is fixed.
2. *Holding firm then one large retreat* (Riley and Zeckhauser 1983 for holding firm; Cialdini et al. 1975,
   JPSP, "door-in-the-face", a large request followed by a clearly smaller one). Shared: an extreme demand
   followed by a single, much smaller one. Differs: Cialdini et al. study compliance with requests, not price
   bargaining; Decoy Gate's retreat lands at a fixed distance above a committed floor.
3. *Commitment and deadline offers* (Schelling 1956; Roth, Murnighan and Schoumaker 1988): the buyer's low
   ladder and firm 60% last bid, and the seller's committed floor at the final answer. Same as for Open Floor.

Also checked: Boulware tactics (Faratin et al. 1998) and Gahboninho (Ben Adar, Sofy and Elmalech 2013; holds
firm to test the opponent, then exploits or compromises): Decoy Gate does not adapt to the opponent's
concession rate at all.

**Conclusion.** Built from known ingredients (an extreme opening held until the last round, a committed
floor, a single late retreat, and a firm final bid), with round-by-round acceptance thresholds tuned by the AI
agents. We did not find this exact combination in the literature we checked; its seller side is close in
spirit to Open Floor (same "floor plus 30" last ask) and its two teams' versions arose separately.

## 4. Strategies not designed by AI agents

| Site strategy | Origin | Sources (located) |
|---|---|---|
| Last Word (`last_offer`, D_E2) | Textbook theory, re-derived for this game by the study (`research/theory_e2.md`). Buyer: bid nothing until the last bid, then the optimal take-it-or-leave-it bid (half the value). Seller: post the optimal price; at the final answer require 20 points of profit, a commitment margin computed in this study. | Ståhl (1972) Bargaining Theory (last-mover advantage in finite alternating offers); Riley and Zeckhauser (1983) QJE (a take-it-or-leave-it price is optimal against one counterpart); Schelling (1956) AER (commitment). |
| Posted Price (`posted_price`, PP_E2) | Textbook theory: the optimal posted price for each side, computed for this game's value distribution. | Riley and Zeckhauser (1983) QJE; context: Myerson and Satterthwaite (1983) JET. |
| Shaded Slow Conceder (`shaded_slow`, CSB_E2) | Textbook theory combined by the study's first iteration: a Boulware concession curve (exponent 0.2) toward the Chatterjee-Samuelson linear-equilibrium bid (2/3 of the own limit plus a constant), with that target as a firm final threshold. In this game the target is a shading heuristic, not an equilibrium. | Faratin, Sierra and Jennings (1998) RAS; Chatterjee and Samuelson (1983) Operations Research. |
| Stubbornness Detector (`deadline_detector`, AGD_E2) | Textbook theory adapted by the study: the Abreu-Gul rule for when to give in to an obstinate opponent, with the cost of delay replaced by the deadline, on top of the Shaded Slow Conceder. | Abreu and Gul (2000) Econometrica; Faratin et al. (1998); Chatterjee and Samuelson (1983). |
| AgentGG (`agentgg`) | Published program: winner of the ANAC 2019 main league (individual utility). Re-implemented by this study for a one-issue price game from its published description and the competition's code as recalled (secondary-source level, `src/negotiation/literature/agentgg.py`), so it is an adaptation, not the original program. | Aydoğan et al. (2020), "Challenges and Main Results of the Automated Negotiating Agents Competition (ANAC) 2019", EUMAS/AT 2020, LNCS 12520, Springer, pp. 366–381. |
| Tit-for-Tat (`tit_for_tat`, tft_dev2) | Common tactic, in the study's practice set of common tactics: open at the extreme, first counter gives up 14.1% of the gap, then mirror the opponent's last concession point for point. | Faratin et al. (1998) (behavior-dependent "imitative" tit-for-tat tactics; the project's baselines cite them as the source of absolute tit-for-tat); Baarslag, Hindriks and Jonker (2013), "A tit for tat negotiation strategy for real-time bilateral negotiations", Complex Automated Negotiations, SCI 435, pp. 229–233 (Nice Tit for Tat, ANAC 2011 finalist). |
| Last-Minute Ultimatum (`ultimatum20`, holdout(20)) | Common tactic, in the study's practice set: give nothing until the last offer, then the other side's latest price moved 20 points your way, take it or leave it. | Schelling (1956) (commitment); Roth, Murnighan and Schoumaker (1988) AER (deals cluster at the deadline); Sandholm and Vulkan (1999) AAAI-99 (with deadlines, early offers signal weakness). |
| Computer-Tuned Champion (`search_champion`, control seed 5 winner, C\*) | Computer tuning in this study: CMA-ES plus random draws over a fixed 26-number strategy template (bidding, opponent response and acceptance parts, nesting the time-dependent tactics and the four theory strategies), tuned against the practice opponents; the winner of the fifth of five independent runs was chosen by the pre-specified rule. | Template structure: Baarslag et al. (2014) "Decoupling Negotiating Agents to Explore the Space of Negotiation Strategies" (bidding/opponent model/acceptance); tuning method: Hansen and Ostermeier (2001), Evolutionary Computation 9(2) (CMA-ES); precedent for tuning negotiation strategies by computer: Renting, Hoos and Jonker (2020) AAMAS; Matos, Sierra and Jennings (1998) ICMAS. |
| Pocket Rule (`pocket_rule`, pocket seed 3) | Computer search in this study over very short, memorizable rules (three numbers: opening, share of the remaining distance conceded each round, final margin). The winning rule concedes 18% of the remaining distance per round, a time-dependent schedule of the Faratin kind. | Faratin et al. (1998) (time-dependent tactics); Hansen and Ostermeier (2001) (the search method). |

## 5. Summary of statements used on the site

| Strategy | Label | Statement |
|---|---|---|
| Open Floor | Designed by an AI agent in this study | Built from known ingredients (a fixed price, a committed floor and a single last-round offer); we did not find this exact rule, an unchanging ask a fixed 30 points above a floor used only for the final answer, in the literature we checked. |
| Open Floor, Cheat-Sheet Version | Simplified from an AI-designed strategy in this study | Same as Open Floor: built from known ingredients; we did not find this exact rule in the literature we checked. |
| Signal Floor | Designed by an AI agent in this study | Built from known ingredients (hold high, two late steps to a committed floor, a firm last offer); we did not find the rule of spacing the last two offers so they point to the floor in the literature we checked. |
| Ratchet | Designed by an AI agent in this study | This is essentially a published slow-start concession tactic over a narrow price band plus a lower last-moment acceptance threshold, with numbers tuned by the AI agent. |
| Decoy Gate | Designed by AI agents in this study | Built from known ingredients (an extreme opening, a committed floor, one late retreat and a firm last bid); we did not find this exact combination in the literature we checked. |

## 6. Limits

- Full texts were not read for most sources; comparisons use abstracts, bibliographic records and the
  project's earlier verified literature notes.
- HardHeaded (van Krimpen, Looije and Hajizadeh 2013, SCI 435, pp. 223–227), Atlas3 (Mori and Ito, ANAC 2015)
  and the Fawkes (Koeman et al., ANAC 2013 winner) were located only as publication records; their decision
  rules were not compared. AgentK (Kawaguchi, Fujita and Ito; ANAC 2010 winner) was checked at abstract level
  (concedes toward an estimate of the opponent's best offer near the end), which differs from all four
  AI-designed strategies, none of which models the opponent.
- Practitioner negotiation books and most of the experimental-bargaining literature were not searched
  systematically. A rule such as "ask a fixed amount above your walk-away price" may well appear in practitioner
  advice; the site therefore never says more than "we did not find this exact rule in the literature we
  checked".
- The check was done by one AI agent in one session, after the results were known (looked at after the results
  were in). It does not change any result.
