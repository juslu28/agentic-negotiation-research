# Literature library: development half

*Written 2026-11-29, before discovery and before any family was implemented (protocol section 4.3).*

The library lists published negotiation-tactic families, each adapted to single-issue price haggling in E0 and specified precisely enough to be implemented from the text, with two instances (parameterizations) per family. It is split into a development half and a held-out half. **This file holds only the development half.** The full library (both halves: sources, mechanisms, specs, instances, the near-duplicate analysis, the secret salt and every hash) is sealed outside the repository, so that discovery workers cannot learn which families are held out.

## Split, counts and sealing

- **Families: 17.** Fewer than 20 distinct families were defensible once candidates that, with a single issue, duplicate a development-pool family or each other were folded together. As protocol section 4.3 requires, this is stated before discovery, and the two instances of each family are nested in their family in every analysis.
- **Rule.** The family names are ordered by sha256(secret_salt + ":" + name) (hex digest of the UTF-8 string, ascending); the first ceil(17/2) = 9 form the development half and the remaining 8 the held-out half. The salt was generated with Python secrets.token_hex(32) after every family and spec had been written down, and it exists only in the sealed file. This replaces the public salt "anr-litlib-split-v1" of the protocol draft: with a public salt anyone could hash candidate names and learn which ones are held out (methods review, round 2).
- **Development half: 9 families** (below). **Held-out half: 8 families**, implemented only after the freeze, by an isolated agent, from the sealed specs.
- sha256(secret_salt) = `334b636af86f078630899bdea7ae177c7d79a084f59f5f9237fa6b3321ac69ed`
- sha256 of the sealed full library (`literature_library_full.md`) = `611a2f00561ea68716d108a0a11afe0f99e9893472774a9bdc52ddc34c83cb5a`
- **Verification after the freeze.** Check both hashes against the revealed file, recompute the order from the revealed salt and names, and check that each development section below is identical to the sealed one (the text between the `family-begin` and `family-end` markers is copied verbatim).
- Development opponents use instance 1 (`negotiation.literature.literature_dev_specs()`); instance 2 is specified for every family. Later clarifications of a development spec are recorded below as labeled implementation notes; the sealed file is never edited.

## Implementation notes (added after the split commit)

- Modules in `src/negotiation/literature/` (one per family, single-file strategies that pass
  `negotiation.firewall.check_strategy`, including the speed limit of 1.0 s per pairing at
  n = 10,000): `win_stay_lose_shift`, `gjerstad_dickhaut`, `gahboninho`, `optimal_stopping`,
  `schelling_focal`, `aspiration_adaptation`, `zeuthen`, `nash_seeker`, `ponpoko`.
  `literature_dev_specs(instance=1 or 2)` builds the specs (names `lit_<module>`, and
  `lit_<module>_i2` for instance 2). Tests: `tests/test_literature_dev.py`.
- Reading of the specs (no clarification was needed): own utilities are clipped to [0, 1]
  (convention C2), so a "concession" (C5's d) counts only movement inside the delegate's own IR
  range; an opponent conceding in prices that are still not IR for the delegate registers as
  no concession.
- Development measurements (E0, instance 1, 5,000 matches per pairing and role; "pool" = the 9
  distinct baselines and the 4 theory delegates, opponents weighted equally; payoffs in price
  points per game). These are development numbers, not results:

| family | mean vs pool (both roles) | as seller | as buyer | self-play deal rate | self-play deal rate when v > c |
|---|---|---|---|---|---|
| Win-stay lose-shift | 4.01 | 4.40 | 3.62 | 0.090 | 0.180 |
| Gjerstad-Dickhaut belief trader | 4.00 | 3.83 | 4.17 | 0.233 | 0.467 |
| Gahboninho | 2.18 | 2.15 | 2.21 | 0.069 | 0.138 |
| Optimal-stopping acceptor | 3.52 | 3.55 | 3.49 | 0.294 | 0.588 |
| Schelling focal point | 2.76 | 2.41 | 3.12 | 0.224 | 0.448 |
| Aspiration adaptation | 3.43 | 4.04 | 2.83 | 0.111 | 0.223 |
| Zeuthen risk strategy | 4.19 | 4.37 | 4.01 | 0.169 | 0.339 |
| Nash bargaining seeker | 3.36 | 3.31 | 3.42 | 0.243 | 0.488 |
| PonPokoAgent | 2.50 | 2.40 | 2.60 | 0.055 | 0.111 |
| (reference) Boulware baseline | 3.74 | 3.76 | 3.72 | 0.199 | 0.398 |
| (reference) Linear baseline | 4.11 | 4.11 | 4.10 | 0.236 | 0.473 |

## Distinctness criterion

- **Distinctness criterion.** With a single issue and claims off, two
  candidates belong to one family if they use the same information (time and
  own value only; the opponent's last move; the current pair of offers;
  statistics, forecasts or beliefs about the opponent; the opening offers)
  through the same decision rule and differ only in constants or in the shape
  of a curve. Such candidates are folded into one family (often as its second
  instance) or dropped (the case-by-case analysis is in the sealed file).

## Leakage note

Discovery workers see the development families (they are development opponents) and the rule, but not the salt, so they cannot compute which other names are held out. Some candidate families are named as examples in protocol section 4.3; workers are told not to target any family outside this file, and this residual leakage is reported as a limitation.

## Conventions (shared by all specs)

- **C1 Roles.** s = +1 for the seller, -1 for the buyer. Own reservation
  r = ceil(c) (seller) or floor(v) (buyer); own extreme price e = price_max
  (seller) or price_min (buyer); own room R = s(e - r) >= 0. If no IR integer
  price exists (R < 0; impossible on the E0 grids) the delegate walks at every
  turn.
- **C2 Own utility and gain.** u(p) = clip(s(p - r)/R, 0, 1) if R > 0; if R = 0,
  u(p) = 1 when p is at least as good as r for the delegate and 0 otherwise.
  Own gain in points g(p) = s(p - r).
- **C3 Price of a utility level** x in [0, 1]: P(x) = r + s*x*R, rounded toward
  the own side (ceil for the seller, floor for the buyer, after snapping values
  within 1e-9 of an integer) and clipped to the own IR range ([r, e] for the
  seller, [e, r] for the buyer). So P(1) = e and P(0) = r. "round_own" denotes
  the same rounding of any real price.
- **C4 Clock.** tau = t/(T - 1). Own offer turns: seller t = 0, 2, ..., T - 2;
  buyer t = 1, 3, ..., T - 1. The seller's final response is at t = T (accept or
  walk only); a formula that needs tau <= 1 uses min(tau, 1).
- **C5 History.** b = the standing offer (the opponent's latest offer; none at
  t = 0). O_1, ..., O_m = the opponent's offers so far in the current game,
  oldest first, made at clocks x_1, ..., x_m; u_k = u(O_k); u_best = max_k u_k
  (0 if m = 0); "the opponent's best offer" is an O_k attaining u_best (the
  latest on ties); d = u_m - u_(m-1) is the opponent's latest concession
  (defined for m >= 2). y_prev = own utility of the delegate's own previous
  offer in this game (1 before its first offer).
- **C6 Validity and IR.** Every acceptance rule below is AND-ed with "a standing
  offer exists and is IR for the delegate (at least as good as r)". Every offer
  goes through P(.) or is clamped into the own IR range and
  [price_min, price_max]. No claims are made or read. The delegate never
  accepts at t = 0.
- **C7 Opponent-reservation estimate** from the public prior and
  IR-consistency (an eligible opponent never offers a price that is not IR for
  itself). Seller: v_hat = mean of the buyer-value grid points
  >= max(r, highest bid so far); buyer: c_hat = mean of the seller-cost grid
  points <= min(r, lowest ask so far). If no grid point qualifies, the bound
  itself is used. Conditioning on r restricts attention to opponents with whom
  trade is possible. r_hat' denotes v_hat (for a seller) or c_hat (for a
  buyer), and S_hat = s(r_hat' - r) >= 0 the estimated surplus.
- **C8 Randomness** only from the delegate's own stream (info.rng), with fresh
  draws for every match at each own turn, so draws never depend on the
  opponent's private value.
- **C9 Default final response** (seller at t = T): accept iff the standing offer
  is IR (with no later move, accepting weakly dominates walking). Families
  state any different rule.
- **C10 Order of a turn.** Unless stated otherwise: compute the turn's offer and
  threshold, accept if the acceptance rule holds, otherwise make the offer.

## Development families (in split order)

| rank | family | sha256(salt + ":" + name) |
|---|---|---|
| 1 | Win-stay lose-shift | 098987571019edd28f5a194a60d3404a45ce2c0f7d7f29d48cd72efa6149bd9f |
| 2 | Gjerstad-Dickhaut belief trader | 113f84664a862e2e9ce07c809ad12d89bee15c09db33858b93df5d2419f1394d |
| 3 | Gahboninho | 1460156ee8d109fbd9534559f23afd868c56cb0384c49a6dda58c22753938999 |
| 4 | Optimal-stopping acceptor | 1eb77e0e1d755d3ceb8ec08afba7662e2338225e95e5183960da2e248c431cc2 |
| 5 | Schelling focal point | 226bd80749e19acc45c95f01177b1373ed3fc61d8c18b55c2413cfb1e47d8d83 |
| 6 | Aspiration adaptation | 284935851fe8284c75f2d1fcf9983ef6bfa16dc6e3a0aaafb097402c98bd9912 |
| 7 | Zeuthen risk strategy | 3e05f1284fd1b36c985e87bea77f8bb0a4bc50638d92cbdea6cbc8e592e64a13 |
| 8 | Nash bargaining seeker | 5be8b3417b91aced913c5839981b5f202f8df3baaa6a8c197796a2a1b8562a41 |
| 9 | PonPokoAgent | 73edd467b5c46d1b02141b207f9abe7361e79d106a61cd4b7b59422a12f857c8 |

<!-- family-begin: Win-stay lose-shift -->
### Win-stay lose-shift

- **Source.** Nowak, M., & Sigmund, K. (1993). A strategy of win-stay,
  lose-shift that outperforms tit-for-tat in the Prisoner's Dilemma game.
  *Nature* 364, 56-58. doi:10.1038/364056a0 [abstract-level]. A repeated-game
  strategy, adapted here to concession moves in the way that tit-for-tat was
  adapted to negotiation by Faratin et al. (1998).
- **Mechanism.** The Pavlov rule repeats its previous move after a good outcome
  ("win") and switches move after a bad one ("lose"). Here the moves are
  "concede" and "hold", and a win is a concession by the opponent in reply.
- **Spec** (constants (ours)).
  - Own position y = 1 at the opening (offer e). Moves: CONCEDE
    (y <- max(0, y - Delta)) or HOLD (y unchanged). The first move after the
    opening is CONCEDE.
  - At later own turns: win iff m >= 2 and d >= eps; after a win repeat the
    previous move, after a loss switch to the other move.
  - Offer P(y) (after the move); accept iff b is at least as good as P(y).
    Final response: C9.
- **Instance 1:** Delta = 0.1, eps = 0.01. **Instance 2:** Delta = 0.2,
  eps = 0.01.
- **Distinct from the pool:** it conditions its next move on whether its own
  last move was rewarded.
<!-- family-end -->

<!-- family-begin: Gjerstad-Dickhaut belief trader -->
### Gjerstad-Dickhaut belief trader

- **Source.** Gjerstad, S., & Dickhaut, J. (1998). Price formation in double
  auctions. *Games and Economic Behavior* 22(1), 1-29 [abstract-level; RePEc
  record].
- **Mechanism.** Traders form beliefs about the probability that a given ask or
  bid will be accepted from the observed frequencies of bids, asks and their
  acceptance or rejection, without any belief about the other side's type or
  strategy. They quote the price that maximizes their expected surplus under
  these beliefs.
- **Spec** (seller; the buyer is the mirror image).
  - Belief that an ask a is accepted: qh(a) = N/(N + M) with
    N = B(>= a) + kappa*P0(a) and M = RA(<= a) + kappa*(1 - P0(a)), where
    B(>= a) = the number of the buyer's offers in this game at or above a,
    RA(<= a) = the number of the delegate's own previous asks at or below a
    (each was rejected by a counter-offer), and P0(a) = the share of the
    buyer-value grid at or above a. Buyer: qh(p) for a bid p with
    N = A(<= p) + kappa*P0B(p) and M = RB(>= p) + kappa*(1 - P0B(p)), where
    A(<= p) counts the seller's asks at or below p, RB(>= p) the delegate's own
    previous bids at or above p, and P0B(p) is the share of the seller-cost
    grid at or below p.
  - Offer the IR integer price p maximizing g(p)*qh(p) (ties: the higher qh).
    Accept iff g(b) >= (1 - q)*max_p g(p)*qh(p). Final response: C9.
- **Instance 1:** kappa = 2. **Instance 2:** kappa = 0.5.
- **Distinct from the pool:** expected-surplus quotes from beliefs about
  acceptance probabilities learned from the game's history.
<!-- family-end -->

<!-- family-begin: Gahboninho -->
### Gahboninho

- **Source.** Ben Adar, M., Sofy, N., & Elmalech, A. (2013). Gahboninho:
  Strategy for balancing pressure and compromise in automated negotiation. In
  *Complex Automated Negotiations: Theories, Models, and Software Competitions*
  (SCI 435), 205-208. Springer. doi:10.1007/978-3-642-30737-9_13
  [abstract-level]. Behaviour as summarized by Baarslag et al. (2013) (see
  lit_scoping.md section 1.4). Runner-up of ANAC 2011 and winner of its
  qualifying round.
- **Mechanism.** Gahboninho opens with maximal pressure and tests whether the
  opponent concedes while it holds firm. It keeps up the pressure on opponents
  that concede anyway (exploiting them) and adapts its stubbornness against
  hard-headed ones, conceding toward the best offer they have made.
- **Spec** (constants (ours)).
  - Probe phase (tau < tau_p): offer e; accept iff u(b) >= 0.95.
  - After the probe, at each own turn: opponent concession rate
    rho = (u_m - u_1)/(m - 1) if m >= 2, else 0.
    - Pressure mode (rho >= rho0): target = max(u_best, 1 - lam*tau).
    - Compromise mode (rho < rho0): z = (tau - tau_p)/(1 - tau_p);
      target = u_best + (1 - u_best)*(1 - z)^2.
  - Offer P(target); accept iff u(b) >= target.
  - Final response: accept iff u(b) >= the target at tau = 1 in the current
    mode.
- **Instance 1:** tau_p = 0.2, rho0 = 0.02, lam = 0.15. **Instance 2:**
  tau_p = 0.3, rho0 = 0.05, lam = 0.25.
- **Distinct from the pool:** holds firm to test, then exploits concessive
  opponents and concedes only to hard-headed ones (the reverse of tit-for-tat's
  reciprocity).
<!-- family-end -->

<!-- family-begin: Optimal-stopping acceptor -->
### Optimal-stopping acceptor

- **Source.** Baarslag, T., & Hindriks, K. V. (2013). Accepting optimally in
  automated negotiation with incomplete information. *AAMAS 2013*, 715-722
  [abstract-level; accepted manuscript at eprints.soton.ac.uk/373623].
- **Mechanism.** Acceptance is treated as an optimal-stopping problem: the
  opponent's future offers are modelled as random draws from a distribution.
  Backward induction over the remaining offers gives, at every moment, the
  threshold above which accepting beats waiting.
- **Spec.**
  - k = the number of opponent offers still to come after the standing one:
    seller at turn t: (T - t)/2; buyer at turn t: (T - 1 - t)/2.
  - F = the distribution of a future opponent offer's own utility, on the grid
    {0, 0.01, ..., 1}. Thresholds: a_0 = 0;
    a_j = (1 - q)^2 * E_F[max(X, a_(j-1))]. The current threshold is a_k.
  - Accept iff u(b) >= a_k. Bidding is a plain linear concession floored by the
    threshold: offer P(max(a_k, 1 - tau)) (the seller's opening offers e).
    Final response: C9 (k = 0).
- **Instance 1:** F = a normal distribution with mean and SD
  max(sd_min, population SD) of u_1..u_m (SD sd1 when m = 1), discretized on the
  grid (weights proportional to the density, normalized); sd_min = 0.05,
  sd1 = 0.2. **Instance 2:** F uniform on the grid (uninformed).
- **Distinct from the pool:** dynamic-programming acceptance thresholds.
<!-- family-end -->

<!-- family-begin: Schelling focal point -->
### Schelling focal point

- **Sources.** Schelling, T. C. (1960). *The Strategy of Conflict*. Harvard
  University Press (focal points) [secondary-source level]. Schelling, T. C.
  (1956). An essay on bargaining. *American Economic Review* 46(3), 281-306
  (commitment; references.bib).
- **Mechanism.** When bargainers must coordinate their expectations, the
  outcome gravitates to a focal point, a prominent solution such as an even
  split or a round number, and a bargainer who has reached it can credibly
  refuse to move further. The delegate computes a prominent price from the
  public opening offers and commits to it.
- **Spec.**
  - Openings: the seller's offer at t = 0 and the buyer's at t = 1. The
    delegate opens at e.
  - Focal price F = the multiple of G nearest to the midpoint of the two
    openings (exact halves round up, for both roles, so two such delegates
    agree). If F is not IR for the delegate, F = the IR multiple of G closest
    to the midpoint (seller: the smallest multiple of G >= r; buyer: the
    largest multiple of G <= r), or r if there is none in
    [price_min, price_max].
  - The buyer at t = 1 computes F with its own opening e; it accepts the
    seller's opening iff that is at least as good as F, else it opens at e.
  - From its second own turn on: offer F; accept iff b is at least as good as
    F. Final response: accept iff b is at least as good as F (commitment).
- **Instance 1:** G = 10. **Instance 2:** G = 5.
- **Distinct from the pool:** coordination on a salient round compromise,
  computed once, then commitment.
<!-- family-end -->

<!-- family-begin: Aspiration adaptation -->
### Aspiration adaptation

- **Sources.** Sauermann, H., & Selten, R. (1962). Anspruchsanpassungstheorie
  der Unternehmung. *Zeitschrift fur die gesamte Staatswissenschaft* 118,
  577-597. Selten, R. (1998). Aspiration adaptation theory. *Journal of
  Mathematical Psychology* 42, 191-214. Rosenfeld, A., & Kraus, S. (2012).
  Modeling agents based on aspiration adaptation theory. *Autonomous Agents and
  Multi-Agent Systems* 24, 221-254. doi:10.1007/s10458-010-9158-x
  [bibliographic and abstract-level].
- **Mechanism.** A boundedly rational satisficer holds an aspiration level and
  adjusts it in steps, raising it after success and lowering it after failure.
  It accepts any outcome that meets its current aspiration.
- **Spec** (constants (ours)).
  - Aspiration A = 1 at the delegate's first own turn (the seller's opening
    offers e).
  - At each own turn with a standing offer: success iff m >= 2 and d >= eps
    (the opponent's latest move conceded at least eps); failure otherwise.
    Success: A <- min(1, A + up). Failure: A <- max(u(b), A - down).
  - Accept iff u(b) >= A (after the update); otherwise offer P(A). Final
    response: C9.
- **Instance 1:** eps = 0.01, up = 0.02, down = 0.10. **Instance 2:** up = 0 (no
  upward adaptation), down = 0.05.
- **Distinct from the pool:** concedes after the opponent stands firm and
  raises its demand after the opponent concedes, in fixed steps.
<!-- family-end -->

<!-- family-begin: Zeuthen risk strategy -->
### Zeuthen risk strategy

- **Sources.** Zeuthen, F. (1930). *Problems of Monopoly and Economic Warfare*.
  London: Routledge. Harsanyi, J. C. (1956). Approaches to the bargaining
  problem before and after the theory of games: a critical discussion of
  Zeuthen, Hicks and Nash theories. *Econometrica* 24(2), 144-157.
  doi:10.2307/1905748 [abstract-level]. Rosenschein, J. S., & Zlotkin, G.
  (1994). *Rules of Encounter: Designing Conventions for Automated Negotiation
  among Computers*. MIT Press (the monotonic concession protocol)
  [secondary-source level].
- **Mechanism.** Each side's willingness to risk conflict is the fraction of its
  current gain that it would lose by accepting the other side's offer instead
  of having its own accepted, and the side with the lower willingness must
  concede. It concedes just enough that the other side becomes the one with
  the lower willingness; Harsanyi showed that this process leads to the Nash
  solution.
- **Spec.**
  - x = the delegate's current position (its previous offer; e before its
    first offer). Own gain g(p) = s(p - r); the opponent's estimated gain
    go(p) = -s(p - r_hat') with r_hat' from C7. Risks:
    risk_me(x) = (g(x) - max(g(b), 0))/g(x) if g(x) > 0, else 0;
    risk_opp(x) = (go(b) - max(go(x), 0))/go(b) if go(b) > 0, else 0.
  - The seller's opening offers e. At an own turn with a standing offer: if b
    is at least as good as x, accept. Else if risk_me(x) > risk_opp(x), hold
    (offer x again). Else concede: scan the integer prices from x toward b
    (excluding b) and offer the first x2 with risk_me(x2) > risk_opp(x2); if
    there is none, accept b.
  - Final response: C9.
- **Instance 1:** as above. **Instance 2** (strict monotonic concession
  protocol): also walk when the rule says "hold" and neither of the opponent's
  last two offers was a concession (a move of at least one point toward the
  delegate).
- **Distinct from the pool:** who concedes is decided by comparing risk limits,
  using an estimate of the opponent's gains.
<!-- family-end -->

<!-- family-begin: Nash bargaining seeker -->
### Nash bargaining seeker

- **Source.** Nash, J. F. (1950). The bargaining problem. *Econometrica* 18(2),
  155-162. doi:10.2307/1907266.
- **Mechanism.** The agent aims at the Nash bargaining solution, the agreement
  that maximizes the product of the two sides' gains over disagreement; with
  payoffs linear in price this is the midpoint of the two reservation prices.
  The unknown opponent reservation is replaced by an estimate that is updated
  from the opponent's offers.
- **Spec.** N = round_own(r + s*alpha*S_hat), with S_hat from C7 recomputed at
  every own turn, clamped. Offer N from the first own turn on; accept iff b is
  at least as good as N. Final response: C9.
- **Instance 1:** alpha = 1/2 (the symmetric Nash solution). **Instance 2:**
  alpha = 0.6 (a generalized Nash product g^alpha go^(1 - alpha) with more
  weight on the delegate).
- **Distinct from the pool:** a fairness target (the estimated midpoint of the
  reservations) held from the start.
<!-- family-end -->

<!-- family-begin: PonPokoAgent -->
### PonPokoAgent

- **Source.** Aydogan, R., Fujita, K., Baarslag, T., Jonker, C. M., & Ito, T.
  (2021). ANAC 2017: Repeated multilateral negotiation league. In *Advances in
  Automated Negotiations* (SCI 905), 101-115. Springer.
  doi:10.1007/978-981-15-5869-6_7 [read: the agent description, including the
  five patterns below]. Winner of ANAC 2017 (individual utility).
- **Mechanism.** At the start of each negotiation PonPokoAgent picks one of five
  concession patterns at random, so that opponents cannot predict it; each
  pattern gives the highest and lowest utility of its offers as functions of
  time, some with oscillating |sin| terms. It offers a random bid between the
  two levels and accepts any offer above the lowest level.
- **Spec.** At game start draw k uniformly from {1, ..., 5}. With
  w = min(tau, 1):
  - (1) H = 1 - 0.1w; L = 1 - 0.1w - |sin(40w)|
  - (2) H = 1 - 0.1w; L = 1 - 0.22w
  - (3) H = 1 - 0.1w; L = 1 - 0.15w - |sin(20w)|
  - (4) H = 1 - 0.05w; L = 1 - 0.1w if w <= 0.99, else 1 - 0.3w
  - (5) H = 1 - 0.15w|sin(20w)|; L = 1 - 0.21w|sin(20w)|
  - L and H are clipped to [0, 1]. Offer an integer price drawn uniformly
    between P(L) and P(H), inclusive. Accept iff u(b) > L (strict). Final
    response: the same rule.
- **Instance 1:** as published. **Instance 2:** every coefficient multiplying w
  doubled ((1) 0.2 in H and L; (2) H 0.2, L 0.44; (3) H 0.2, L 0.3; (4) H 0.1,
  L 0.2 or 0.6; (5) H 0.3, L 0.42); the |sin| amplitudes and frequencies are
  unchanged.
- **Distinct from the pool:** a randomized choice among concession patterns,
  and non-monotone (oscillating) offers.
<!-- family-end -->
